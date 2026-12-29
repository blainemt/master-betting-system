# Round 024 PREREG — where does the big-band edge come from? (NHL assists NO split) + 10-seed stability of CM/HY at 500x/1000x
Written Dec 16 2026 12:33 AM PT, before any round 024 ticket is built or scored. Paper only. No fetches, no orders, no sells, no messages. Data: round_017/rows_exposed.csv (read-only, Oct 9 – Dec 14, 66 slates, age_h <= 3 quotes). Markup: round 021 fit, log M(n) = 0.143 + 0.0097 n; real payout = min(1/(askprod × M(n)), 1000); real implied = 1/payout. Blaine's 50x/100x/250x/500x/1000x targets are an idea being tested, not a rule. A miss is a selection problem to fix, never "big parlays don't work".

All of this is EXPOSED data (rounds 017–023 already looked at it). Nothing here can promote a rule to live tickets; only the frozen held-out can (HELDOUT_FREEZE_R022.md + this round's HELDOUT_ADDENDUM_HY.md).

## Definitions (same as round 023 unless noted)
- High-alt legs (A): NO on KXNBAPTS k >= 20, KXNBA3PT k >= 3, KXNHLPTS k >= 2. Assists legs (S): NO on KXNHLAST, any k. Low rungs excluded everywhere.
- CM: A + S, ask [.80, .97], one rung per (date, series, player) closest to .88 (tie higher k), random leg order.
- HY: same legs, tier 1 = ask [.80, .88] closest .84, tier 2 = (.88, .97] closest .88 for players with no tier-1 rung; tier 1 in random order first, then tier 2.
- Ablations (new): HY1 = HY with assists restricted to k = 1; HY2 = HY with assists restricted to k >= 2; HYA = HY without assists (as round 023).
- Bands (real post-markup U): 250x [200, 320], 500x [400, 640], 1000x [800, 1280]. 1–3 random games per draw, 200 draws per slate, 30 tries, main seed 24.
- R_adj = hits / Σ real implied. CIs: date-clustered bootstrap (2,000 resamples) 95%.

## Part 1 — leg level (no tickets)
For the CM leg pool and, separately, all quoted rungs passing the ask filter: leg R = Σ NO wins / Σ ask, split by assists k = 1 vs k >= 2 and ask band [.80, .84], (.84, .88], (.88, .92], (.92, .97]; same split for A legs by series. Excess = R − 1.
- H1a: assists k = 1 legs beat their asks (R CI lower > 1) → SUPPORTED; CI upper < 1 → REFUTED; else INCONCLUSIVE. Same for k >= 2 (H1b) and for A legs (H1c).
- H1d: assists minus A, leg R difference (paired by date bootstrap) at the same ask band.

## Part 2 — ticket level, CM and HY at 250x/500x/1000x (main seed 24)
- Per ticket record the leg mix: #A-NBA, #A-NHL pts, #S k=1, #S k>=2.
- Split tickets by (a) assists share of legs above vs at-or-below the band's median, (b) NHL-heavy (NHL legs >= 50% of legs) vs NBA-heavy. Report R_adj [CI] per side and the ratio high/low [CI].
- Component survival on the same tickets (raw asks, no markup): R_part(S) = Σ 1[all S legs won] / Σ Π ask(S legs); R_part(A) likewise. This says which component's survival beats its asks.
- H2: "the big-band edge comes from the assists legs" is SUPPORTED at a band if all three hold: R_part(S) CI lower > 1, R_part(A) point <= 1.05, and HYA R_adj point < 1 at that band (or HYA unbuildable). REFUTED if R_part(S) CI upper < 1 or R_part(A) CI lower > 1 while R_part(S) <= 1. Otherwise INCONCLUSIVE.
- H3 (k split, paired on the same draws where both are built): HY1 vs HY2 $1 P&L and R_adj at each band. SUPPORTED/REFUTED by paired P&L CI excluding 0, else INCONCLUSIVE. Also report feasibility of each.

## Part 3 — seed stability (CM and HY at 500x and 1000x)
- Seeds 2401–2410, each a full independent rerun (200 draws per slate, 30 tries, same rules as round 023).
- Report per seed: tickets, hits, hitting slates, R_adj [CI], $1 P&L. Across seeds: mean, SD, min, max of R_adj; # seeds with point > 1; # seeds with CI lower > 1; pooled-over-seeds R_adj with date-clustered CI (seed pooling removes draw noise, not slate noise).
- Stability call: STABLE-ABOVE-1 if >= 9/10 points > 1 AND >= 8/10 CI lowers > 1; SIGN-STABLE if >= 9/10 points > 1 but fewer CI lowers clear 1; UNSTABLE otherwise.

## Held-out
HY is added as a separate held-out arm in HELDOUT_ADDENDUM_HY.md (committed with this prereg). Dec 15 is NOT scored this round unless a complete settled Dec 15 pool with placement asks is already on disk; as of writing it is not (rows_exposed.csv ends 2026-12-14, grok_rounds/daily ends 2026-12-14, no newer quote pull). No paid data fetched.

## Caveats known up front
Markup is extrapolated past ~40 legs. Hits at 500x–1000x are few and slate-clustered. Legs are added in random order: this tests build rules, not player-level picks. Multiple bands and splits tested with no multiplicity correction; treat single-cell CIs above 1 as leads, not proof.
