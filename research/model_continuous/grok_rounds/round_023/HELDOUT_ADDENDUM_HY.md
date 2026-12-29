# Held-out addendum: HY arm (written Dec 16 2026 12:33 AM PT, round 024 prereg commit, before any Dec 15+ slate is scored)
Paper only. Adds a SEPARATE held-out arm to HELDOUT_FREEZE_R022.md. Nothing in the round 022 freeze is changed. These HY rules are frozen as of this commit and must not change after any Dec 15+ result is seen.

## Arm HY (hybrid lowest-ask-first), from round 023
- Legs: NO on high alt lines (NBA points k >= 20, NBA threes k >= 3, NHL points k >= 2) plus NHL assists NO (any k). No low rungs.
- Tier 1: ask [0.80, 0.88], one rung per (series, player) closest to 0.84 (tie: higher k). Tier 2: ask (0.88, 0.97], closest to 0.88, only for (series, player) with no tier-1 rung.
- Order: tier-1 legs in random order, then tier-2 legs in random order; add until U = 1/(askprod × M(n)) lands in the band; 30 tries.
- Bands: 250x [200, 320], 500x [400, 640], 1000x [800, 1280]. Primary: 3-game HY at real 1000x (parallel to frozen CM rule 1). Secondary: 1–3 game HY at 500x and 1000x.
- Markup: round 021 fit, log M(n) = 0.143 + 0.0097 n, unchanged. Real payout = min(1/(askprod × M(n)), 1000).
- Seed 2416, 200 draws per slate, same code path as round_023/run_r023.py (HY branch).
- Paired comparison vs frozen CM on the same draws (same seed stream is NOT required; compare pooled R_adj and $1 P&L).

## Data and window
Same as the freeze: slates Dec 15 – Dec 21 2026 PT (extend with the same rules if fewer than 7 settled slates); score only a COMPLETE settled pool with every KXNBAPTS / KXNBA3PT / KXNHLPTS / KXNHLAST market for the slate's games, NO ask within 3 h of tip, final settlement, built like round_017/rows_exposed.csv. No paid fetches. Partial pools do not count.

## Verdict rules (decided now)
- CONFIRMED: pooled held-out R_adj CI lower > 1. FAILED: pooled R_adj point < 1 with >= 7 settled slates and expected hits >= 3. Otherwise PENDING.
- HY vs CM: HY is preferred only if its held-out R_adj is not below CM's by more than 0.2 AND it is CONFIRMED; otherwise no change.
- Held-out is the only thing that can promote HY to live ticket building.

## Status at addendum
Dec 15: not scored; no complete settled Dec 15 pool with placement asks on disk.
