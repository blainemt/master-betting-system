# REPORT — NHL opposing-starter SV% × team B2B vs Kalshi ask (paper only)

**Decision: NULL. Nothing promoted.**

Factor: walk-forward shrunk save percentage of the opposing starting goalie (z-scored with fixed constants), multiplied by whether that team is on a back-to-back (`f = sv_z * team_b2b`). One coefficient `g` added to `logit(ask)` on YES sides of KXNHLGOAL and KXNHLAST. Backlog B-INJ-02 × B-TRAV-02. Sample `ff03_nhl_opp_svz_b2b_r5`.

PREREG and split were committed first at `c381fc626` (TRAIN date < 2026-03-06, TEST >= 2026-03-06). Quotes are the existing R5 cache (not regenerated). Game-clustered bootstrap, 2000 draws, seed 20261203. Fee: `r = y - ask - 0.07*ask*(1-ask)`. Holm across the four preregistered tests.

## TEST (primary)

| Stat | n (games) | Estimate | 95% CI | Holm p |
|---|---|---|---|---|
| dBrier(factor p) − dBrier(ask) | 1,082 (271) | −0.0018 | [−0.0057, +0.0022] | 1.00 |
| Value-slice hit − ask (pts) | 299 (166) | **+0.22** | [−3.81, +4.24] | 1.00 |
| Value-slice fee-adjusted r (¢ / $1) | 299 (166) | **−0.79** | [−4.82, +3.25] | 1.00 |

The value slice is sides with `p_factor - ask - fee > 0`. Mean ask on that slice is 0.178 (hit 0.181): these are low-ask YES prices, not 80% floor legs. After the Kalshi fee the point estimate is slightly negative. Every CI includes 0, so the factor does not beat the ask out of sample.

Descriptive (not in the Holm family): dLogloss vs ask −0.0047 [−0.0147, +0.0050], n=1,082.

TEST dates: 2026-03-06 to 2026-04-15. 187 TEST sides (66 games) have a nonzero factor (opponent on a B2B). Series mix: 659 goal, 423 assist.

## TRAIN coefficient

`g = −0.32` [−1.21, +0.68], n=861 YES sides, 268 games (68 B2B games), Holm p=1.00. The sign is the intuitive one (a better opposing starter on a B2B night lowers the player's YES log-odds) but the CI includes 0. TRAIN dates: 2025-12-01 to 2026-03-05 (earlier R5 markets lacked a valid pre-start ask).

## Coverage and drops

12,000 R5 NHL goal/assist markets → 2,623 with a valid last pre-start YES ask in [0.02, 0.98] → 1,943 joined to an opposing starter (861 TRAIN / 1,082 TEST). 680 unjoined, almost all after the goalie file's 2025-26 regular-season end (2026-04-16), including playoffs. 232 scalar/DNP, 838 no pre-start quote, 8,133 failed the bid≤ask∈(0,1) candle filter (the same thin NHL quote survival R5 reported).

## Why this is a null, and how sure

Promotion required a value-slice hit−ask CI entirely above 0, a fee-adjusted r CI entirely above 0, Holm p < 0.05 on both, and a dBrier CI entirely below 0. None of those hold.

**Confidence: medium.** The TEST n is adequate for a medium-to-large edge, and the fee-adjusted point estimate is the wrong sign. A small effect is still compatible with the wide CI on `g`, because only about one in six sides is a B2B night. This is one frozen specification (box-score primary goalie as the pregame starter; team B2B from the goalie-file schedule). It is not a claim that every goalie-start idea is dead.

No production or ticket-floor change.
