# Pre-Flight audit, Dec 10 2026 slate (partial: updated 8:10 PM PT)

Sources: research/preflight/REJECT_LOG.jsonl (3 rows dated 2026-12-10, all CAUTION on staged DEC10A, which was never placed), research/preflight/2026-12-10_DEC10B_pf.md and _dry.md (15/15 PASS), 2026-12-10_DEC10A_STAGED.md. Leg results from Kalshi finalized market results (kq.py, read-only).

Real tickets: DEC10B (Bet Placer, Pre-Flight ran) and GB50, GB100, GB250, GB500, GB1000 (placer unknown, receipts only, no Pre-Flight log).

## False rejects (rejected/swapped legs that hit)
- None rejected or swapped. CAUTION flags (not rejects, DEC10A staged only): Trae Young 1+ threes YES hit (3 made); Dillon Brooks 2+ reb YES and Saddiq Bey 2+ reb YES not final.

## False passes (passed Pre-Flight, then missed)
- DEC10B: Anfernee Simons 1+ threes YES (ask 0.83, model 0.854, PASS with INFO cal_use missing): MISSED, 0 threes. DEC10B now 5 hit, 1 missed, 9 not final.

## Legs not checked by Pre-Flight (GB tickets skipped it)
| Ticket | Leg | Side | Ask | Final |
|---|---|---|---|---|
| GB250 | Isaiah Joe 6+ assists (DET@PHI) | no | 0.94 | MISSED, 8 assists |
| GB250 | Tre Jones 2+ assists (CHI@ORL) | yes | 0.93 | MISSED, 1 assist |
| GB500 | Karl-Anthony Towns 30+ points (NYK@CHA) | no | 0.90 | MISSED, 33 pts |
| GB1000 | Mikal Bridges 20+ points (NYK@CHA) | no | 0.90 | MISSED, 20 pts |
| GB1000 | Trae Young 25+ points (IND@WAS) | no | 0.88 | MISSED, 26 pts |
| GB1000 | Tristan da Silva 2+ rebounds (CHI@ORL) | yes | 0.87 | MISSED, 1 reb |
| GB1000 | Ryan Rollins 2+ rebounds | yes | 0.90 | MISSED, 1 reb |
| GB250 | Zaccharie Risacher 2+ rebounds | yes | 0.88 | MISSED, 1 reb |
| GB50 | Sidy Cissoko 4+ threes | no | 0.93 | MISSED, 4 made |

## Counts
- False rejects: 0. False passes: 1 (Simons; 7 DEC10B legs pending).
- UNVERIFIED checks: 0 seen in the DEC10B log.
- Tickets that skipped Pre-Flight: 5 of 6 (GB50, GB100, GB250, GB500, GB1000).
- Unchecked GB legs that missed so far: 9. Raw model p was below the ask on 7 of 9 (Cissoko and Risacher were above it).

## Update ~9:25 PM PT
| Ticket | Leg | Side | Ask | Final |
|---|---|---|---|---|
| GB250 | Collin Gillespie 5+ points (OKC@PHX) | yes | 0.86 | MISSED, 3 pts |
| GB250 | Miles Bridges 4+ rebounds (OKC@PHX) | yes | 0.85 | MISSED, 3 reb |
| GB500 | Dillon Brooks 5+ threes (OKC@PHX) | no | 0.92 | MISSED, 5 made |
| GB1000 | Jaden McDaniels 6+ assists (MIN@SAC) | no | 0.86 | MISSED, 8 ast |
| GB100 | Kevin Durant 4+ threes (HOU@LAC) | no | 0.89 | Not final; yes market bids 0.99 |
| GB100 | Gui Santos 2+ rebounds (DEN@GSW) | yes | 0.88 | Not final; yes market 0.01/0.05 |
- Counts: false rejects 0; false passes 1 (Simons, DEC10B unchanged). UNVERIFIED checks: 0. Tickets that skipped Pre-Flight: 5 of 6. Unchecked GB legs that missed (final): 13; raw model p was below the ask on 9 of 13 (Cissoko, Risacher, Gillespie and Bridges were at or above it).

## Update ~10:20 PM PT (all tickets settled; GB250 has 1 leg not yet final)
- GB100 final misses: Kevin Durant 4+ threes NO (made 5) and Gui Santos 2+ reb YES (1 reb).
- More unchecked GB misses: Gui Santos 15+ pts NO (16, GB250), Darryn Peterson 10+ pts YES (6, GB250), Tari Eason 3+ threes NO (3, GB500), Julian Strawther 15+ pts NO (17, GB500), Kevin Durant 30+ pts NO (33, GB500), Matisse Thybulle 6+ reb NO (6, GB1000), Gui Santos 3+ threes NO (4, GB50).
- DEC10B is fully graded: 14 hit, 1 missed (Simons, the only false pass).
- Final counts: false rejects 0; false passes 1; UNVERIFIED checks 0; tickets that skipped Pre-Flight 5 of 6. Unchecked GB legs that missed: 22, with raw model p below the ask on 13 of them.
