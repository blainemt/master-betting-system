# Pre-Flight audit, Dec 9 2026 slate (final: updated 10:10 PM PT)

Source: research/preflight/REJECT_LOG.jsonl (0 rows dated 2026-12-09) and research/preflight/2026-12-09_DEC09A_STAGED.md (staged run at 2:20 PM PT, --floor 0.85). Leg results from Kalshi finalized market results (kq.py, read-only).

Only one real ticket on Dec 9: DEC09A (HRLV5F5D7, 7 CBB alt-spread NO legs). Pre-Flight's staged mode checks only NBA/NHL legs, so all 7 CBB legs were out of scope: its table is empty and no leg got a verdict. Treat DEC09A as having effectively skipped Pre-Flight (build-process gap, not a model issue).

## False rejects (rejected/swapped legs that hit)
- None. No Dec 9 rejects or swaps were logged.

## False passes (passed Pre-Flight, then missed)
- None. No leg received a PASS verdict.

## Legs not checked by Pre-Flight (CBB out of scope)
| Leg | Side | Ask | Final |
|---|---|---|---|
| Marquette by 49.5+ (UNH@MARQ) | no | 0.89 | MISSED, margin 51 |
| Xavier by 48.5+ (PFW@XAV) | no | 0.93 | hit, margin 40 |
| CSUN by 10.5+ (CSUN@Fresno St) | no | 0.85 | hit (Kalshi NO, exp value 14) |
| BYU by 20.5+ (USU@BYU) | no | 0.90 | hit (Kalshi NO, exp value 13) |
| Gonzaga by 57.5+ (UIW@GONZ) | no | 0.93 | hit (exp value 33) |
| Utah by 31.5+ (CBU@UTAH) | no | 0.93 | hit (exp value 3) |
| Murray St by 67.5+ (UAPB@MURR) | no | 0.94 | hit (exp value 36) |

## Counts
- False rejects: 0. False passes: 0.
- UNVERIFIED checks: 0 (no checks ran on these legs).
- Tickets that skipped Pre-Flight (effectively): 1 of 1 (DEC09A; staged file exists but covered 0 of 7 legs).
- Unchecked legs so far: 6 hit, 1 missed, 0 pending.
