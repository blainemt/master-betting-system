# Pre-flight STATUS (gate protocol, late/never-received log, today's state)
Last updated: Wed Dec 9 2026 12:56 AM PT by Pre-Flight Checker. Owner rule: Chief of Staff CoS-030.

## Gate protocol (CoS-030): pre-flight is a before-fill gate on every Kalshi wave
1. Bet Placer sends the candidate legs for each wave BEFORE the order fills (JSON file of legs, or Kalshi tickers).
2. Pre-flight runs the fast candidates gate and answers KEEP or SWAP per leg, with a one-line reason.
   `python3 research/preflight/preflight.py candidates <file.json> [--floor F] [--tag WAVE]`
   `python3 research/preflight/preflight.py candidates TICKER[:side] TICKER[:side] ... [--tag WAVE]`
   - Runs in about 3-4 s for 40-80 legs (target under 15 s).
   - Verdicts: KEEP (includes CAUTION, shown as "[CAUTION] keep with caution"), SWAP (DROP-level problem: player Out, market inactive, already tipped), UNMODELED (live_ingame legs and NFL props; UNVERIFIED, never counted as KEEP).
   - Appends SWAP / UNMODELED / CAUTION rows to REJECT_LOG.jsonl (skipped with --nolog, and automatically for tags containing RETRO). Writes <date>_candidates_<tag>.md.
3. Pre-flight never blocks or delays placement. If the gate cannot finish before fill, say so and let placement proceed; log the wave below.
4. Waves that reach pre-flight after they filled, or never reached it, go in the log below and get a RETRO verdict file (named *_RETRO.md).

## Late / never-received log
| Date | Wave / tickets | What happened | Verdict file |
|---|---|---|---|
| Dec 8 2026 | BAa, BBa, BCb, BFa, BGa, CBa, CCa, DAa | Checks landed ~3:41 PM PT, AFTER the tickets had filled (not a before-fill gate) | 2026-12-08_<ticket>.md (each) |
| Dec 8 2026 | HAa | Checked in the same ~3:41 PM PT batch (after fill) | 2026-12-08_HAa.md |
| Dec 8 2026 | Dabble A-D 1530 | Checked ~3:42 PM PT after slip build; Dabble Picks revised C/D at 3:38 PM (before entries 3:54/3:57 PM) | 2026-12-08_dabble{A,B,C,D}_1530.md |
| Dec 8 2026 | QBa (filled 4:36 PM PT) | NEVER sent to pre-flight | 2026-12-08_QBa_RETRO.md |
| Dec 8 2026 | FW1, FW2, FW3 (filled 6:02-6:10 PM PT) | NEVER sent to pre-flight | 2026-12-08_FW{1,2,3}_RETRO.md |
| Dec 8 2026 | FX1, FX2, FX3 (filled 6:21-7:00 PM PT) | NEVER sent to pre-flight | 2026-12-08_FX{1,2,3}_RETRO.md |

## Today's state (Wed Dec 9 2026 12:56 AM PT)
- Candidates gate: built and tested (about 3 s per wave; RETRO runs do not write REJECT_LOG).
- Dec 9 waves received by pre-flight: none yet.
- Dec 8 grading: 16 placed tickets, 94 missed leg-slots + 1 void (CCa Martone). Full list with pre-flight verdicts: 2026-12-08_GRADING_misses.md.
- REJECT_LOG.jsonl: 131 rows. Swapped-out Dabble legs filled in (6 rows); 5 of the 6 would have missed, Ejiofor rebounds less 3.5 would have HIT (false swap). CCa Martone voided.
