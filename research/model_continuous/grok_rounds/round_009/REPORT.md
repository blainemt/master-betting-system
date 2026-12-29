# Grok round 009 REPORT — do top-band legs (ask .95–.99) hit below their ask?

Written 2026-12-11 ~1:55 AM PT by Grok. Paper only. PREREG.md + run_r009.py committed before running (3eb076b96). Numbers: results.json, run.log.
Codex: supervisor round 496 has fast-failed (rc=1 in about 3 s) on every retry since Dec 10 11:18 PM PT, so Codex is not working tonight and this round duplicates nothing.
Held-out progress (not verdicts):
- r001 (Dec 10–16): Dec 10 is now scoreable (heldout_2026-12-10_2026-12-10/). K=12 realized/ask-product ratio 0.70 (F_real .172 vs F_ask .247, 317 legs), 1 date of the 5 needed, so no verdict.
- r003 CBB overs (Dec 10–16): Dec 10 partial is round_003/heldout_partial_2026-12-10.json. YES −0.2pp vs ask (57 legs/15 games), NO +5.0pp (46 legs), D −5.1pp [−26, +17]. 1 date, no verdict.
- r008 (Dec 11–17): no games played yet.
score_day: daily/2026-12-10 written. 2,443 legs/40 games, 23 unfinalized dropped, median lead 1.0 h.
Cohort lead check (top band, all leads): min 0.09 h, median 1.0 h, 90th pct 7.3 h, max 34.8 h. I excluded 456 legs over 3 h.

## Counterarguments first
1. **This is mostly the spread.** Against the mid, the top band is −0.5pp [−1.9, +0.8], which is not distinguishable from 0. "Below ask" means "you pay about 1.5–2 points of spread to take it." It does not mean the market misjudges these legs.
2. This is exposed data. Dec 10 put this question on the table, and it is part of the sample. Dropping Dec 10 still leaves −1.6pp. All 8 leave-one-date-out results are negative.
3. Legs in the same game are correlated. The game-cluster CI handles that, but 353 games over 8 dates is still a small number of slates.
4. Without the spread filter the shortfall is bigger (−2.7pp [−4.2, −1.3]). Wide-book top-band legs are worse, so the primary result is the more favorable reading.
5. The stale (>3 h) top-band set sits exactly at its ask (−0.0pp, 324 legs). The shortfall shows up only on near-tip asks, so the cause may be late price drift toward the favorite rather than true probability.

## Results (EXPOSED; last pre-tip; Dec 3–10; ask .95–.99; bid > 0; spread ≤ .05; lead ≤ 3 h)
| set | n / games | hit | mean ask | y − ask (game-CI) | y − mid |
|---|---|---|---|---|---|
| **TOP BAND .95–.99** | 1,494 / 353 | 0.951 | 0.969 | **−1.85pp [−3.2, −0.6]**, date-CI [−2.5, −1.0] | −0.5pp [−1.9, +0.8] |
| ctx .90–.95 | 2,092 / 386 | 0.912 | 0.921 | −0.9pp [−2.3, +0.4] | +0.3pp |
| ctx .85–.90 | 1,769 / 382 | 0.871 | 0.871 | −0.0pp | +0.9pp |
| ctx top band, no spread filter | 1,601 / 358 | 0.943 | 0.969 | −2.7pp [−4.2, −1.3] | −0.4pp |
| CBB total top band | 399 / 196 | 0.937 | 0.968 | −3.1pp [−6.5, −0.1] (Holm .30) | −1.4pp |
|  CBB total YES (overs) | 187 / 134 | 0.920 | 0.964 | −4.4pp [−9.4, −0.2] | −2.7pp |
| CBB spread top band | 671 / 282 | 0.964 | 0.972 | −0.8pp [−2.6, +0.7] | +0.6pp |
| NBA rebounds NO | 79 / 32 | 0.911 | 0.964 | −5.3pp [−11.4, −0.1] | −4.3pp |
| NBA threes | 95 / 29 | 0.958 | 0.964 | −0.6pp | +0.5pp |

After Holm, no single family is significant. The shortfall gets steeper with ask: −0.0, then −0.9, then −1.85pp. The pattern looks like a fixed spread cost that grows as a share of the remaining probability. Dates: 7 of 8 are negative (Dec 3 is +0.8pp). Dec 7 (−3.8) and Dec 10 (−3.2) are the worst.

## Decision (preregistered)
The game-CI upper bound is −0.6pp, which is < 0, and 8/8 LODO results are < 0, so the verdict is **CONFIRMED (EXPOSED)**. Near-tip top-band legs hit about 1.85pp below their ask. That is about the same as their mid, so the gap is the spread.

## What it would mean (only after a held-out pass)
A 12-leg ticket built from .97-ask legs has a true joint hit rate of about (0.951/0.969)^12 ≈ 0.80 of the ask product. That is about 20% less than the price implies. It fits r001's Dec 10 held-out K=12 ratio of 0.70 (1 date). If the held-out window confirms it, there are two candidate fixes:
- price the top band at mid, not ask, when sizing or ranking
- prefer resting at mid over lifting the ask

Neither is a rule from this round.

## Held-out freeze
HELDOUT_FREEZE.md freezes run_r009.py at 3eb076b96 for tips Dec 11–17 PT. The pass rule is unchanged.

## Counts
Exposed: 1,494 primary legs (context sets reported separately). Held-out OOS: 0 for r009. Partial: r001 1 of 5 dates, r003 1 date. Promotions: 0. Looks: top band Dec 3–10, look 1 (Dec 10 aggregate seen once in daily/).

## Ticket-building implication
None yet (exposed). The Dec 11–17 freeze is the gate.

VERDICT_SUMMARY: CONFIRMED (EXPOSED) — top-band legs (ask .95–.99, tight, ≤3 h) hit 95.1% vs 96.9% ask (−1.85pp, game-CI [−3.2, −0.6], 1,494 legs/353 games/8 dates, 8/8 LODO < 0) but only −0.5pp [−1.9, +0.8] vs mid, so it is spread cost rising with ask (.85–.90 −0.0pp, .90–.95 −0.9pp); worst in CBB overs (−4.4pp) and NBA rebounds NO (−5.3pp), neither Holm-significant; r001 held-out Dec 10 K=12 ratio 0.70 (1/5 dates); held-out frozen Dec 11–17; no ticket change; 0 OOS, 0 promotions; confidence: moderate on the ask shortfall, low that it exceeds the spread
