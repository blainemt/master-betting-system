# Frozen held-out rules from round 022 (written Dec 16 2026 12:30 AM PT, before any Dec 15+ slate is scored)
Paper only. These rules are frozen as of this commit. They must not be changed after any Dec 15+ result is seen. Exposed data (Oct 9 – Dec 14) produced them; the held-out tests whether they hold forward.

## Held-out window and data
- Slates Dec 15 – Dec 21 2026 PT (extend forward with the same rules if fewer than 7 settled slates).
- Score only when a COMPLETE settled pool with placement asks is on disk for the slate: every KXNBAPTS / KXNBA3PT / KXNHLPTS / KXNHLAST market for that slate's games, with a NO ask quoted within 3 h of tip (age_h <= 3) and a final settlement, built the same way as round_017/rows_exposed.csv. No paid fetches. A partial pool (e.g. only the legs of Blaine's real combos, or forward_tracker rows) does not count.
- Markup: round 021 fit, log M(n) = 0.143 + 0.0097 n, unchanged. Real payout = min(1/(askprod × M(n)), 1000).

## Frozen rules (from round 022)
1. **CM three-game stacks at real 1000x.** Legs: NO on high alt lines (NBA points k >= 20, NBA threes k >= 3, NHL points k >= 2) plus NHL assists NO (any k); ask [0.80, 0.97]; one rung per (series, player), closest to 0.88 (tie: higher k). Exactly 3 games per ticket. Legs added in random order until U = 1/(askprod × M(n)) is in [800, 1280], i.e. an ask product of about 1,900x (M(n) × 1000). Primary held-out metric: R_adj (hits / Σ real implied) with date-clustered CI, plus raw hits vs expected hits.
2. **F / FM at 50x–100x.** F: high-alt NO legs with ask [0.80, 0.88], rung closest to 0.84; FM: F plus NHL assists NO in [0.80, 0.88]. 1–3 games, bands U in [40, 60] and [80, 125]. Fallback when F/FM can't be built on a game set: CM (.80–.97). Metrics: R_adj and paired $1 P&L vs C/CM on the same draws.
3. **No low rungs** in any build: NBA points k <= 15, NBA threes 1+/2+, NHL points 1+ are excluded. Also no .90+-only stacks.

## Held-out verdict rules (decided now)
- CONFIRMED (rule 1 or 2): pooled held-out R_adj CI lower > 1. FAILED: pooled R_adj point < 1 with >= 7 settled slates and expected hits >= 3. Otherwise PENDING (too few expected hits; keep accumulating slates with no rule changes).
- Rule 3 is FAILED only if low-rung legs beat high-alt legs at the same ask in the held-out (paired leg-level diff CI lower > 0).
- A held-out result is the only thing that can promote a rule to live ticket building. Seed 2215, 200 draws per slate, 30 tries, same code path as round_022/run_r022.py.

## Status at freeze
Dec 15: not scored. No complete settled Dec 15 pool with placement asks is on disk (round_017 quotes end Dec 14; grok_rounds/daily ends 2026-12-14). Round 023's hybrid build (HY) is NOT part of this freeze.
